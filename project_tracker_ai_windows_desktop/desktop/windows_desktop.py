import atexit
import builtins
import math
import os
import psutil
import re
import signal
import sqlite3
import subprocess
import sys
import time
import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox, ttk
from pathlib import Path

APP_NAME = "Project Tracker AI"

# ------------------------------------------------------------------
# Glassmorphic theme  — deep navy + indigo-glow palette
# ------------------------------------------------------------------
THEME = {
    # Backgrounds
    "bg":           "#080E1C",
    "bg2":          "#0C1220",
    "sidebar":      "#0D1424",
    "card":         "#111828",
    "card_alt":     "#162035",
    "card_glass":   "#131C35",
    "border":       "#253060",
    "border_glow":  "#5B52F0",
    "border_soft":  "#1A2448",

    # Indigo brand
    "indigo":       "#5B52F0",
    "indigo_dark":  "#4338CA",
    "indigo_light": "#7B74FF",
    "indigo_soft":  "#1E2A5E",
    "indigo_glow":  "#3B35B0",
    "indigo_text":  "#9CA3AF",

    # Accent colours
    "emerald":      "#00E5A0",
    "emerald_dark": "#00B87A",
    "emerald_soft": "#082A1E",
    "emerald_text": "#00F5A0",

    "amber":        "#F59E0B",
    "amber_soft":   "#251A06",
    "amber_text":   "#FCD34D",

    "coral":        "#FF4D6D",
    "coral_soft":   "#250A14",
    "coral_text":   "#FF7090",

    # Text
    "gray_text":    "#7A8BB8",
    "gray_faint":   "#3D4A6A",
    "text":         "#E8EEFF",
    "text_dim":     "#A8B4D8",
    "track":        "#141E38",
}

RADIUS = 14
SIDEBAR_EXPANDED = 220
SIDEBAR_COLLAPSED = 64


def app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parents[1]


ROOT = app_root()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

RUNTIME_DIR = Path(
    os.getenv(
        "PROJECT_TRACKER_RUNTIME",
        str(Path(os.getenv("LOCALAPPDATA", str(ROOT / "runtime"))) / "ProjectTrackerAI"),
    )
)
LOG_DIR = RUNTIME_DIR / "logs"
LOG_FILE = LOG_DIR / "bot.log"
PID_FILE = RUNTIME_DIR / "bot.pid"

BOT_PROCESS: subprocess.Popen | None = None


def install_safe_print() -> None:
    original_print = builtins.print

    def safe_print(*args, **kwargs):
        clean_args = []
        for arg in args:
            text = str(arg)
            clean_args.append(text.encode("utf-8", errors="replace").decode("utf-8", errors="replace"))
        try:
            original_print(*clean_args, **kwargs)
        except UnicodeEncodeError:
            ascii_args = [str(arg).encode("ascii", errors="replace").decode("ascii") for arg in clean_args]
            original_print(*ascii_args, **kwargs)

    builtins.print = safe_print


def load_env_file(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def load_settings() -> None:
    load_env_file(ROOT / ".env")
    if getattr(sys, "frozen", False):
        load_env_file(Path(sys.executable).resolve().parent / ".env")


def ensure_runtime() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    (RUNTIME_DIR / "reports").mkdir(parents=True, exist_ok=True)
    (RUNTIME_DIR / "data").mkdir(parents=True, exist_ok=True)


def resource_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PROJECT_TRACKER_ROOT"] = str(ROOT)
    env["PROJECT_TRACKER_RUNTIME"] = str(RUNTIME_DIR)
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(ROOT) + (os.pathsep + existing_pp if existing_pp else "")
    return env


def write_log(line: str) -> None:
    ensure_runtime()
    with LOG_FILE.open("a", encoding="utf-8") as fh:
        fh.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {line}\n")


def _pid_running(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def get_status() -> dict:
    global BOT_PROCESS
    if BOT_PROCESS is not None:
        code = BOT_PROCESS.poll()
        if code is None:
            return {"running": True, "state": "running", "pid": BOT_PROCESS.pid}
        write_log(f"Bot exited with code {code}.")
        BOT_PROCESS = None
        try:
            PID_FILE.unlink()
        except FileNotFoundError:
            pass
        return {"running": False, "state": f"exited ({code})"}

    try:
        pid = int(PID_FILE.read_text(encoding="utf-8").strip())
    except Exception:
        return {"running": False, "state": "stopped"}
    if _pid_running(pid):
        return {"running": True, "state": "running", "pid": pid}
    try:
        PID_FILE.unlink()
    except FileNotFoundError:
        pass
    return {"running": False, "state": "stopped"}


def get_uptime_seconds(pid: int | None) -> float | None:
    if not pid:
        return None
    try:
        proc = psutil.Process(pid)
        return max(0.0, time.time() - proc.create_time())
    except Exception:
        return None


def format_duration(seconds: float | None) -> str:
    if seconds is None:
        return "--"
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h {m}m"
    if m:
        return f"{m}m {s}s"
    return f"{s}s"


def bot_command() -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, "--bot"]
    return [sys.executable, str(Path(__file__).resolve()), "--bot"]


def check_settings() -> dict:
    ensure_runtime()
    required = {
        "API_ID": "Telegram API ID",
        "API_HASH": "Telegram API hash",
        "PHONE": "Telegram phone number",
    }
    recommended = {
        "GEMINI_API_KEY": "Gemini API key",
        "GMAIL_USER": "Gmail sender",
        "GMAIL_APP_PASSWORD": "Gmail app password",
        "REPORT_RECIPIENT_EMAIL": "Report recipient email",
    }
    missing_required = [label for key, label in required.items() if not os.getenv(key)]
    missing_recommended = [label for key, label in recommended.items() if not os.getenv(key)]
    db_candidates = [
        ROOT / "app" / "data" / "project.db",
        ROOT / "data" / "project.db",
        RUNTIME_DIR / "data" / "project.db",
    ]
    session_candidates = [
        ROOT / "project_tracker_session.session",
        RUNTIME_DIR / "project_tracker_session.session",
    ]
    drive_credential_candidates = [
        ROOT / "mycreds.txt",
        RUNTIME_DIR / "mycreds.txt",
    ]
    if getattr(sys, "frozen", False):
        drive_credential_candidates.append(Path(sys.executable).resolve().parent / "mycreds.txt")
    database_ready = any(path.exists() for path in db_candidates)
    return {
        "ok": not missing_required and database_ready,
        "missingRequired": missing_required,
        "missingRecommended": missing_recommended,
        "databaseReady": database_ready,
        "telegramSessionReady": any(path.exists() for path in session_candidates),
        "driveCredentialsReady": any(path.exists() for path in drive_credential_candidates),
        "runtimeDir": str(RUNTIME_DIR),
        "logFile": str(LOG_FILE),
    }


def do_start() -> dict:
    global BOT_PROCESS
    ensure_runtime()
    if get_status()["running"]:
        return {"ok": True, "message": "Bot is already running."}

    missing = []
    for name in ("API_ID", "API_HASH", "PHONE"):
        if not os.getenv(name):
            missing.append(name)
    if missing:
        return {
            "ok": False,
            "message": "Missing required settings: " + ", ".join(missing) + ". Add them in the .env file and restart the app.",
        }
    if not check_settings()["databaseReady"]:
        return {
            "ok": False,
            "message": "SQLite database was not found. Restore app/data/project.db or data/project.db, then restart the app.",
        }

    log_handle = LOG_FILE.open("a", encoding="utf-8", errors="replace")
    try:
        BOT_PROCESS = subprocess.Popen(
            bot_command(),
            cwd=str(ROOT),
            env=resource_env(),
            stdout=log_handle,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        PID_FILE.write_text(str(BOT_PROCESS.pid), encoding="utf-8")
        write_log(f"INFO Started bot process pid={BOT_PROCESS.pid}.")
        time.sleep(1.5)
        code = BOT_PROCESS.poll()
        if code is not None:
            BOT_PROCESS = None
            try:
                PID_FILE.unlink()
            except FileNotFoundError:
                pass
            write_log(f"ERROR Bot exited immediately with code {code}.")
            return {
                "ok": False,
                "message": f"Bot exited immediately with code {code}.",
            }
        return {"ok": True, "message": "Bot started successfully."}
    except Exception as exc:
        BOT_PROCESS = None
        write_log(f"ERROR Failed to start bot: {exc!r}")
        return {"ok": False, "message": f"Could not start bot: {exc}"}


def do_stop() -> dict:
    global BOT_PROCESS
    status = get_status()
    if not status["running"]:
        return {"ok": True, "message": "Bot is already stopped."}

    pid = status.get("pid")
    try:
        if BOT_PROCESS is not None and BOT_PROCESS.poll() is None:
            BOT_PROCESS.terminate()
            try:
                BOT_PROCESS.wait(timeout=10)
            except subprocess.TimeoutExpired:
                BOT_PROCESS.kill()
        elif pid:
            os.kill(int(pid), signal.SIGTERM)
        BOT_PROCESS = None
        try:
            PID_FILE.unlink()
        except FileNotFoundError:
            pass
        write_log("INFO Stopped bot process.")
        return {"ok": True, "message": "Bot stopped successfully."}
    except Exception as exc:
        write_log(f"ERROR Failed to stop bot: {exc!r}")
        return {"ok": False, "message": f"Could not stop bot: {exc}"}


def cleanup_bot_process() -> None:
    global BOT_PROCESS
    try:
        if BOT_PROCESS is not None and BOT_PROCESS.poll() is None:
            BOT_PROCESS.terminate()
            try:
                BOT_PROCESS.wait(timeout=10)
            except subprocess.TimeoutExpired:
                BOT_PROCESS.kill()
            BOT_PROCESS = None
        elif PID_FILE.exists():
            pid = int(PID_FILE.read_text(encoding="utf-8").strip())
            if psutil.pid_exists(pid):
                process = psutil.Process(pid)
                process.terminate()
                try:
                    process.wait(timeout=10)
                except psutil.TimeoutExpired:
                    process.kill()
    except Exception:
        pass
    finally:
        try:
            PID_FILE.unlink()
        except FileNotFoundError:
            pass


atexit.register(cleanup_bot_process)


def asset_path(filename: str) -> Path | None:
    candidates = [ROOT / "assets" / filename]
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / "assets" / filename)
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def fetch_dashboard_data() -> dict:
    ensure_runtime()
    settings = check_settings()
    db_candidates = [
        Path(settings["runtimeDir"]) / "data" / "project.db",
        ROOT / "app" / "data" / "project.db",
        ROOT / "data" / "project.db",
    ]
    db_path = next((p for p in db_candidates if p.exists()), None)
    empty = {"active": 0, "completed": 0, "at_risk": 0, "employees": [], "next_milestone": "--"}
    if db_path is None:
        return empty
    try:
        conn = sqlite3.connect(str(db_path), timeout=2)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) AS c FROM tasks WHERE status IS NULL OR status NOT IN ('done','completed')")
        active = cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) AS c FROM tasks WHERE status IN ('done','completed')")
        completed = cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) AS c FROM tasks WHERE progress IS NOT NULL AND progress < 40")
        at_risk = cur.fetchone()["c"]
        cur.execute(
            """
            SELECT sender_name, AVG(COALESCE(progress, 0)) AS avg_progress, COUNT(*) AS task_count
            FROM tasks
            WHERE sender_name IS NOT NULL AND sender_name != ''
            GROUP BY sender_name
            ORDER BY avg_progress DESC
            LIMIT 6
            """
        )
        employees = [
            {"name": row["sender_name"], "progress": round(row["avg_progress"] or 0), "tasks": row["task_count"]}
            for row in cur.fetchall()
        ]
        conn.close()
        return {
            "active": active,
            "completed": completed,
            "at_risk": at_risk,
            "employees": employees,
            "next_milestone": "See reports" if completed or active else "--",
        }
    except Exception:
        return empty


def open_path(path: Path) -> None:
    ensure_runtime()
    target = str(path)
    try:
        if sys.platform.startswith("win"):
            os.startfile(target)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", target])
        else:
            subprocess.Popen(["xdg-open", target])
    except Exception as exc:
        messagebox.showerror(APP_NAME, f"Could not open {target}: {exc}")


# ====================================================================
# Drive OAuth helper
# ====================================================================

def _find_client_secrets() -> "Path | None":
    candidates = [ROOT / "client_secrets.json", ROOT / "credentials.json"]
    if getattr(sys, "frozen", False):
        candidates += [
            Path(sys.executable).resolve().parent / "client_secrets.json",
            Path(sys.executable).resolve().parent / "credentials.json",
        ]
    return next((p for p in candidates if p.exists()), None)


def _find_mycreds_path() -> Path:
    candidates = [ROOT / "mycreds.txt", RUNTIME_DIR / "mycreds.txt"]
    return next((p for p in candidates if p.exists()), ROOT / "mycreds.txt")


def reauthorize_drive() -> dict:
    """Run browser OAuth flow and save a valid refresh_token to mycreds.txt."""
    import json as _json, webbrowser, http.server, threading, urllib.parse
    secrets_path = _find_client_secrets()
    if not secrets_path:
        return {"ok": False, "message": "client_secrets.json not found next to the app."}
    try:
        with open(secrets_path, encoding="utf-8") as f:
            raw = _json.load(f)
        cfg = raw.get("installed") or raw.get("web") or raw
        client_id = cfg["client_id"]
        client_secret = cfg["client_secret"]
        token_uri = cfg.get("token_uri", "https://oauth2.googleapis.com/token")
    except Exception as e:
        return {"ok": False, "message": f"Could not read client_secrets.json: {e}"}

    REDIRECT = "http://localhost:8765"
    SCOPE = "https://www.googleapis.com/auth/drive"
    AUTH_URL = (
        f"https://accounts.google.com/o/oauth2/auth"
        f"?client_id={urllib.parse.quote(client_id)}"
        f"&redirect_uri={urllib.parse.quote(REDIRECT)}"
        f"&response_type=code"
        f"&scope={urllib.parse.quote(SCOPE)}"
        f"&access_type=offline&prompt=consent"
    )
    code_holder: list = []
    server_done = threading.Event()

    class _Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            p = urllib.parse.urlparse(self.path)
            code_holder.extend(urllib.parse.parse_qs(p.query).get("code", []))
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<h2>Authorization complete. You can close this tab.</h2>")
            server_done.set()
        def log_message(self, *a): pass

    try:
        srv = http.server.HTTPServer(("localhost", 8765), _Handler)
    except Exception as e:
        return {"ok": False, "message": f"Could not start local auth server: {e}"}

    def _serve():
        srv.timeout = 120
        while not server_done.is_set():
            srv.handle_request()
        srv.server_close()

    threading.Thread(target=_serve, daemon=True).start()
    webbrowser.open(AUTH_URL)
    server_done.wait(timeout=125)
    if not code_holder:
        return {"ok": False, "message": "Authorization timed out or was cancelled."}

    try:
        import requests as _req
        resp = _req.post(token_uri, data={
            "code": code_holder[0], "client_id": client_id,
            "client_secret": client_secret, "redirect_uri": REDIRECT,
            "grant_type": "authorization_code",
        }, timeout=30)
        token_data = resp.json()
    except Exception as e:
        return {"ok": False, "message": f"Token exchange failed: {e}"}

    if "refresh_token" not in token_data:
        return {"ok": False, "message": f"No refresh_token in response: {token_data}"}

    creds_out = {
        "access_token": token_data.get("access_token"),
        "client_id": client_id, "client_secret": client_secret,
        "refresh_token": token_data["refresh_token"],
        "token_expiry": None, "token_uri": token_uri, "user_agent": None,
        "revoke_uri": "https://oauth2.googleapis.com/revoke",
        "id_token": None, "id_token_jwt": None, "token_response": token_data,
        "scopes": [SCOPE], "token_info_uri": "https://oauth2.googleapis.com/tokeninfo",
        "invalid": False, "_class": "OAuth2Credentials", "_module": "oauth2client.client",
    }
    out_path = _find_mycreds_path()
    with open(out_path, "w", encoding="utf-8") as f:
        _json.dump(creds_out, f, indent=2)
    return {"ok": True, "message": f"Google Drive authorized!\nCredentials saved to:\n{out_path}"}


# ====================================================================
# UI Components — Glassmorphic design system
# ====================================================================

UI_FONTS: dict[str, tuple] = {}


def resolve_font_family(root: tk.Tk) -> str:
    available = set(tkfont.families(root))
    for candidate in ("Segoe UI", "SF Pro Display", "Inter", "Helvetica Neue", "Arial"):
        if candidate in available:
            return candidate
    return "TkDefaultFont"


def build_fonts(root: tk.Tk) -> None:
    family = resolve_font_family(root)
    mono_candidates = ("Consolas", "Cascadia Mono", "JetBrains Mono", "Courier New")
    mono = next((m for m in mono_candidates if m in set(tkfont.families(root))), "Courier New")
    UI_FONTS.update({
        "h1": (family, 20, "bold"),
        "h2": (family, 13, "bold"),
        "body": (family, 10),
        "body_bold": (family, 10, "bold"),
        "label": (family, 8),
        "nav": (family, 10, "bold"),
        "btn": (family, 10, "bold"),
        "stat": (family, 26, "bold"),
        "mono": (mono, 9),
        "tiny": (family, 8),
    })


def _draw_rounded_rect(canvas: tk.Canvas, x1, y1, x2, y2, r=RADIUS, **kw):
    """Draw a smooth rounded rectangle on a canvas."""
    pts = [
        x1+r, y1, x2-r, y1,
        x2, y1, x2, y1+r,
        x2, y2-r, x2, y2,
        x2-r, y2, x1+r, y2,
        x1, y2, x1, y2-r,
        x1, y1+r, x1, y1,
    ]
    return canvas.create_polygon(pts, smooth=True, **kw)


class MetricCard(tk.Frame):
    """Glassmorphic metric card drawn on a canvas."""
    def __init__(self, parent, label: str, value_color: str = THEME["text"]):
        super().__init__(parent, bg=THEME["bg"])
        self.value_var = tk.StringVar(value="--")
        self._vc = value_color
        self._canvas = tk.Canvas(self, bg=THEME["bg"], highlightthickness=0, bd=0, cursor="arrow")
        self._canvas.pack(fill="both", expand=True)

        self._inner = tk.Frame(self._canvas, bg=THEME["card_glass"])
        self._canvas.create_window(0, 0, anchor="nw", window=self._inner, tags="inner")

        tk.Label(self._inner, text=label.upper(), bg=THEME["card_glass"],
                 fg=THEME["gray_text"], font=UI_FONTS.get("label", ("Arial", 8)),
                 anchor="w").pack(fill="x", padx=14, pady=(16, 2))
        tk.Label(self._inner, textvariable=self.value_var, bg=THEME["card_glass"],
                 fg=value_color, font=UI_FONTS.get("stat", ("Arial", 26, "bold")),
                 anchor="w").pack(fill="x", padx=14, pady=(0, 16))

        self._bg_id = None
        self._canvas.bind("<Configure>", self._layout)

    def _layout(self, _e=None):
        w = self._canvas.winfo_width()
        h = self._canvas.winfo_height()
        if w < 4 or h < 4:
            return
        if self._bg_id is None:
            self._bg_id = _draw_rounded_rect(self._canvas, 0, 0, w, h, RADIUS,
                               fill=THEME["card_glass"],
                               outline=THEME["border"], width=1, tags="card_bg")
            self._canvas.tag_lower(self._bg_id)
        else:
            self._canvas.coords(self._bg_id, self._rect_points(w, h))
        self._inner.place(x=2, y=2, width=max(1, w - 4), height=max(1, h - 4))

    @staticmethod
    def _rect_points(w, h, r=RADIUS):
        return [
            r, 0, w-r, 0, w, 0, w, r,
            w, h-r, w, h, w-r, h, r, h,
            0, h, 0, h-r, 0, r, 0, 0,
        ]

    def set(self, value) -> None:
        self.value_var.set(str(value))


class TaskRow(tk.Frame):
    def __init__(self, parent, name: str, progress: int, tasks: int):
        super().__init__(parent, bg=THEME["card_glass"],
                         highlightbackground=THEME["border_soft"], highlightthickness=1)
        tk.Label(self, text=name, bg=THEME["card_glass"], fg=THEME["text"],
                 font=UI_FONTS.get("body", ("Arial", 10)), width=14, anchor="w").pack(side="left", padx=(10, 0))

        track = tk.Canvas(self, bg=THEME["track"], height=8, highlightthickness=0, cursor="arrow")
        track.pack(side="left", fill="x", expand=True, padx=10)

        if progress >= 70:
            bar_color, text_color = THEME["emerald"], THEME["emerald_text"]
        elif progress >= 40:
            bar_color, text_color = THEME["indigo"], THEME["gray_text"]
        else:
            bar_color, text_color = THEME["coral"], THEME["coral_text"]

        def draw_bar(_event=None) -> None:
            track.delete("all")
            w = max(track.winfo_width(), 10)
            _draw_rounded_rect(track, 0, 0, w, 8, 4, fill=THEME["track"], outline="")
            fw = int(w * progress / 100)
            if fw > 4:
                _draw_rounded_rect(track, 0, 0, fw, 8, 4, fill=bar_color, outline="", tags="bar")

        track.bind("<Configure>", draw_bar)

        tk.Label(self, text=f"{progress}% \u00b7 {tasks} task(s)",
                 bg=THEME["card_glass"], fg=text_color,
                 font=UI_FONTS.get("body_bold", ("Arial", 10, "bold")),
                 width=16, anchor="e").pack(side="left", padx=(0, 10))


class GlassButton(tk.Canvas):
    """A true rounded 'glass' pill button.

    Drawn once on <Configure>; hover/press/disabled states are applied with
    itemconfig only (no delete + redraw), so clicks feel instant. Cursor is
    hand2 while enabled and reverts to a normal arrow when disabled.
    """

    VARIANTS = {
        "primary": {
            "fill": THEME["indigo"], "hover": THEME["indigo_light"],
            "press": THEME["indigo_dark"], "outline": THEME["indigo_light"],
            "text": "#FFFFFF",
        },
        "danger": {
            "fill": THEME["coral_soft"], "hover": "#3A0F1C",
            "press": "#1C0710", "outline": THEME["coral"],
            "text": THEME["coral_text"],
        },
        "secondary": {
            "fill": THEME["card_alt"], "hover": THEME["border_soft"],
            "press": THEME["bg2"], "outline": THEME["border"],
            "text": THEME["text"],
        },
    }

    def __init__(self, parent, text: str, command=None, variant: str = "secondary",
                 width: int = 140, height: int = 36, icon: str = ""):
        super().__init__(parent, width=width, height=height, bg=THEME["bg"],
                          highlightthickness=0, bd=0, cursor="hand2")
        self._command = command
        self._variant = self.VARIANTS[variant]
        self._label = f"{icon}  {text}".strip()
        self._enabled = True
        self._rect_id = None
        self._text_id = None
        self._pressed = False

        self.bind("<Configure>", self._draw)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)

    def _draw(self, _e=None):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 4:
            return
        colour = self._variant["fill"]
        self.delete("all")
        self._rect_id = _draw_rounded_rect(
            self, 1, 1, w - 1, h - 1, h // 2,
            fill=colour, outline=self._variant["outline"], width=1,
        )
        self._text_id = self.create_text(
            w // 2, h // 2, text=self._label,
            fill=self._variant["text"] if self._enabled else THEME["gray_faint"],
            font=UI_FONTS.get("btn", ("Arial", 10, "bold")),
        )

    def _on_enter(self, _e=None):
        if self._enabled and self._rect_id is not None:
            self.itemconfig(self._rect_id, fill=self._variant["hover"])

    def _on_leave(self, _e=None):
        if self._enabled and self._rect_id is not None:
            self.itemconfig(self._rect_id, fill=self._variant["fill"])

    def _on_press(self, _e=None):
        if self._enabled and self._rect_id is not None:
            self._pressed = True
            self.itemconfig(self._rect_id, fill=self._variant["press"])

    def _on_release(self, e=None):
        if not self._enabled:
            return
        was_pressed = self._pressed
        self._pressed = False
        self.itemconfig(self._rect_id, fill=self._variant["hover"])
        # Only fire if the release happened inside the button (a real click).
        if was_pressed and self._command and 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height():
            self._command()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self.configure(cursor="hand2" if enabled else "arrow")
        if self._rect_id is not None:
            self.itemconfig(self._rect_id, fill=self._variant["fill"] if enabled else THEME["card_alt"])
            self.itemconfig(self._text_id, fill=self._variant["text"] if enabled else THEME["gray_faint"])


def _make_glass_card(parent, height=None):
    """Create a canvas+inner-frame glass card that resizes cheaply."""
    cvs = tk.Canvas(parent, bg=THEME["bg"], highlightthickness=0, bd=0, cursor="arrow",
                     height=height if height else 1)
    cvs.pack(fill="x" if height else "both", expand=not height, pady=(0, 14))
    inner = tk.Frame(cvs, bg=THEME["card_glass"])
    cvs.create_window(0, 0, anchor="nw", window=inner, tags="ci")
    bg_id = {"id": None}

    def _rl(_e=None):
        w, h = cvs.winfo_width(), cvs.winfo_height()
        if w < 4 or h < 4:
            return
        if bg_id["id"] is None:
            bg_id["id"] = _draw_rounded_rect(cvs, 0, 0, w, h, RADIUS,
                               fill=THEME["card_glass"],
                               outline=THEME["border"], width=1, tags="cbg")
            cvs.tag_lower(bg_id["id"])
        else:
            cvs.coords(bg_id["id"], MetricCard._rect_points(w, h))
        inner.place(x=2, y=2, width=max(1, w-2), height=max(1, h-2))

    cvs.bind("<Configure>", _rl)
    return inner, cvs


def run_dashboard() -> None:
    load_settings()
    ensure_runtime()
    write_log("INFO Project Tracker AI desktop app opened.")

    root = tk.Tk()
    root.title("Kelvin6k - Project Tracker AI")
    root.geometry("1280x780")
    root.minsize(1080, 680)
    root.configure(bg=THEME["bg"], cursor="arrow")
    build_fonts(root)

    try:
        root.lift()
        root.attributes("-topmost", True)
        root.after_idle(root.attributes, "-topmost", False)
    except Exception:
        pass

    logo_image = None
    logo_file = asset_path("kelvin6k_logo.png")
    if logo_file is not None:
        try:
            logo_image = tk.PhotoImage(file=str(logo_file)).subsample(6, 6)
        except Exception:
            logo_image = None

    shell = tk.Frame(root, bg=THEME["bg"])
    shell.pack(fill="both", expand=True)

    sidebar = tk.Canvas(shell, bg=THEME["sidebar"], width=SIDEBAR_EXPANDED,
                        highlightthickness=0, bd=0, cursor="arrow")
    sidebar.pack(side="left", fill="y")
    sidebar.pack_propagate(False)

    def _draw_sidebar_border(_e=None):
        sidebar.delete("sb_border")
        h = sidebar.winfo_height()
        w = sidebar.winfo_width()
        sidebar.create_line(w-1, 0, w-1, h, fill=THEME["border"], width=1, tags="sb_border")
    sidebar.bind("<Configure>", _draw_sidebar_border)

    sidebar_inner = tk.Frame(sidebar, bg=THEME["sidebar"])
    sidebar.create_window(0, 0, anchor="nw", window=sidebar_inner, tags="sb_inner")

    def _resize_sidebar_inner(_e=None):
        sidebar_inner.place(x=0, y=0, width=sidebar.winfo_width(), height=sidebar.winfo_height())
    sidebar.bind("<Configure>", _resize_sidebar_inner, add="+")

    main_area = tk.Frame(shell, bg=THEME["bg"])
    main_area.pack(side="left", fill="both", expand=True)

    # --- Sidebar brand block ---
    brand_row = tk.Frame(sidebar_inner, bg=THEME["sidebar"])
    brand_row.pack(fill="x", padx=14, pady=(22, 20))
    brand_logo_holder = tk.Frame(brand_row, bg=THEME["sidebar"])
    brand_logo_holder.pack(side="left")
    if logo_image is not None:
        tk.Label(brand_logo_holder, image=logo_image, bg=THEME["sidebar"]).pack(side="left")
        brand_logo_holder.image = logo_image
    else:
        k6_canvas = tk.Canvas(brand_logo_holder, width=36, height=36,
                              bg=THEME["sidebar"], highlightthickness=0, cursor="arrow")
        k6_canvas.pack(side="left")
        _draw_rounded_rect(k6_canvas, 0, 0, 36, 36, 8,
                          fill=THEME["indigo_soft"], outline=THEME["indigo"], width=1)
        k6_canvas.create_text(18, 18, text="K6", fill=THEME["text"],
                              font=UI_FONTS.get("body_bold", ("Arial", 10, "bold")))
    tk.Label(brand_row, text="Kelvin6k", bg=THEME["sidebar"],
             fg=THEME["text"], font=UI_FONTS.get("h2", ("Arial", 13, "bold"))
             ).pack(side="left", padx=(10, 0))

    sep_canvas = tk.Canvas(sidebar_inner, height=1, bg=THEME["sidebar"], highlightthickness=0, cursor="arrow")
    sep_canvas.pack(fill="x", padx=14, pady=(0, 8))
    sep_canvas.bind("<Configure>", lambda e: (
        sep_canvas.delete("all"),
        sep_canvas.create_line(0, 0, sep_canvas.winfo_width(), 0, fill=THEME["border"], width=1)
    ))

    pages: dict[str, tk.Frame] = {}
    nav_items: dict[str, dict] = {}

    NAV_DEFS = [
        ("dashboard", "\u25a6", "Dashboard"),
        ("bot", "\u25b6", "Bot Control"),
        ("reports", "\u25a4", "Reports"),
        ("settings", "\u2699", "Settings"),
    ]

    nav_wrap = tk.Frame(sidebar_inner, bg=THEME["sidebar"])
    nav_wrap.pack(fill="x", padx=8, pady=(4, 0))

    def _nav_colours(key: str):
        info = nav_items[key]
        if info["active"]:
            return THEME["indigo_soft"], THEME["indigo"], THEME["text"]
        if info["hovered"]:
            return THEME["card_alt"], THEME["border"], THEME["text"]
        return THEME["sidebar"], THEME["sidebar"], THEME["gray_text"]

    def render_nav_item(key: str, first_draw: bool = False) -> None:
        info = nav_items[key]
        canvas: tk.Canvas = info["canvas"]
        w = canvas.winfo_width() or (SIDEBAR_EXPANDED - 16)
        h = canvas.winfo_height() or 42
        fill, outline, ic = _nav_colours(key)

        if first_draw or info.get("rect_id") is None:
            canvas.delete("all")
            info["rect_id"] = _draw_rounded_rect(canvas, 2, 2, w-2, h-2, 8, fill=fill, outline=outline, width=1)
            info["accent_id"] = canvas.create_rectangle(2, 8, 5, h-8, fill=fill, outline="")
            info["icon_id"] = canvas.create_text(18, h//2, text=info["icon"], fill=ic, font=("Arial", 12), anchor="w")
            info["text_id"] = canvas.create_text(46, h//2, text=info["label"], fill=ic,
                                                  font=UI_FONTS.get("nav", ("Arial", 10, "bold")), anchor="w")
        else:
            # Fast path: only recolour existing shapes, never delete/recreate.
            canvas.itemconfig(info["rect_id"], fill=fill, outline=outline)
            canvas.itemconfig(info["accent_id"], fill=(THEME["indigo"] if info["active"] else fill))
            canvas.itemconfig(info["icon_id"], fill=ic)
            canvas.itemconfig(info["text_id"], fill=ic)

    def add_nav_item(key: str, icon: str, label: str) -> None:
        canvas = tk.Canvas(nav_wrap, height=42, bg=THEME["sidebar"],
                           highlightthickness=0, cursor="hand2")
        canvas.pack(fill="x", pady=2)
        nav_items[key] = {"canvas": canvas, "icon": icon, "label": label,
                          "active": False, "hovered": False, "rect_id": None}
        canvas.bind("<Configure>", lambda _e, k=key: render_nav_item(k, first_draw=True))
        canvas.bind("<Button-1>", lambda _e, k=key: show_page(k))
        canvas.bind("<Enter>", lambda _e, k=key: _nav_hover(k, True))
        canvas.bind("<Leave>", lambda _e, k=key: _nav_hover(k, False))

    def _nav_hover(key, state):
        nav_items[key]["hovered"] = state
        render_nav_item(key)

    for key, icon, label in NAV_DEFS:
        add_nav_item(key, icon, label)

    sidebar_footer = tk.Label(
        sidebar_inner, text="ROBOTIC & SUSTAINABLE\nCONSTRUCTION TECHNOLOGY",
        bg=THEME["sidebar"], fg=THEME["gray_faint"],
        font=UI_FONTS.get("label", ("Arial", 8)), justify="left",
    )
    sidebar_footer.pack(side="bottom", anchor="w", padx=16, pady=16)

    current_page = {"name": None}

    def show_page(name: str) -> None:
        if current_page["name"] == name:
            return
        # 1) Swap visible frame and repaint the nav bar immediately — no
        #    file/DB work happens before this point, so the click feels instant.
        for frame in pages.values():
            frame.pack_forget()
        pages[name].pack(fill="both", expand=True, padx=28, pady=24)
        for key in nav_items:
            nav_items[key]["active"] = (key == name)
            render_nav_item(key)
        current_page["name"] = name
        root.update_idletasks()  # force the page swap to paint right now

        # 2) Only now do the (potentially slower) data refresh, and only the
        #    parts relevant to the page just shown.
        refresh_ui(pages_hint={name})

    # ------------------------------------------------------------
    # Dashboard Page
    # ------------------------------------------------------------
    dashboard_page = tk.Frame(main_area, bg=THEME["bg"])
    pages["dashboard"] = dashboard_page

    header_row = tk.Frame(dashboard_page, bg=THEME["bg"])
    header_row.pack(fill="x", pady=(0, 20))
    tk.Label(
        header_row, text="Project Tracker AI", bg=THEME["bg"],
        fg=THEME["text"], font=UI_FONTS.get("h1", ("Arial", 20, "bold")), anchor="w"
    ).pack(side="left")

    status_badge_canvas = tk.Canvas(header_row, height=28, width=150,
                                    bg=THEME["bg"], highlightthickness=0, cursor="arrow")
    status_badge_canvas.pack(side="right", padx=(0, 4))
    status_badge_text = tk.StringVar(value="\u25cf  Not started")
    status_badge_fg = [THEME["amber_text"]]
    status_badge_bg = [THEME["amber_soft"]]

    class _BadgeProxy:
        def configure(self, text="", bg=None, fg=None):
            status_badge_text.set(text)
            if bg: status_badge_bg[0] = bg
            if fg: status_badge_fg[0] = fg
            _draw_status_badge()
    status_badge = _BadgeProxy()

    def _draw_status_badge(_e=None):
        status_badge_canvas.delete("all")
        txt = status_badge_text.get()
        w = status_badge_canvas.winfo_width() or 150
        h = status_badge_canvas.winfo_height() or 28
        _draw_rounded_rect(status_badge_canvas, 0, 0, w, h, h//2,
                           fill=status_badge_bg[0], outline=THEME["border"], width=1)
        status_badge_canvas.create_text(w//2, h//2, text=txt,
                                        fill=status_badge_fg[0],
                                        font=UI_FONTS.get("body_bold", ("Arial", 10, "bold")))
    status_badge_canvas.bind("<Configure>", _draw_status_badge)

    metrics_row = tk.Frame(dashboard_page, bg=THEME["bg"])
    metrics_row.pack(fill="x", pady=(0, 18))
    for i in range(4):
        metrics_row.grid_columnconfigure(i, weight=1, uniform="metrics")

    card_active = MetricCard(metrics_row, "Active tasks")
    card_completed = MetricCard(metrics_row, "Completed", value_color=THEME["emerald_text"])
    card_risk = MetricCard(metrics_row, "At risk", value_color=THEME["coral_text"])
    card_milestone = MetricCard(metrics_row, "Next milestone")
    for col, card in enumerate((card_active, card_completed, card_risk, card_milestone)):
        card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 10, 0), ipady=4)

    timeline_card, timeline_outer = _make_glass_card(dashboard_page)
    timeline_outer.pack(fill="both", expand=True, pady=(10, 0))

    tk.Label(
        timeline_card, text="Task Timeline & Progress",
        bg=THEME["card_glass"], fg=THEME["text"],
        font=UI_FONTS.get("h2", ("Arial", 13, "bold")), anchor="w"
    ).pack(fill="x", padx=18, pady=(16, 8))

    div = tk.Canvas(timeline_card, height=1, bg=THEME["card_glass"], highlightthickness=0, cursor="arrow")
    div.pack(fill="x", padx=18)
    div.bind("<Configure>", lambda e: (
        div.delete("all"),
        div.create_line(0, 0, div.winfo_width(), 0, fill=THEME["border"], width=1)
    ))

    timeline_rows = tk.Frame(timeline_card, bg=THEME["card_glass"])
    timeline_rows.pack(fill="both", expand=True, padx=18, pady=(8, 16))
    timeline_empty_label = tk.Label(
        timeline_rows,
        text="No tasks tracked yet. Start the bot to begin collecting real-time updates.",
        bg=THEME["card_glass"], fg=THEME["gray_text"],
        font=UI_FONTS.get("body", ("Arial", 10)),
    )

    # ------------------------------------------------------------
    # Bot Control Page
    # ------------------------------------------------------------
    bot_page = tk.Frame(main_area, bg=THEME["bg"])
    pages["bot"] = bot_page

    bot_header = tk.Frame(bot_page, bg=THEME["bg"])
    bot_header.pack(fill="x", pady=(0, 18))
    tk.Label(bot_header, text="Bot Process Control", bg=THEME["bg"],
             fg=THEME["text"], font=UI_FONTS.get("h1", ("Arial", 20, "bold")), anchor="w"
             ).pack(side="left")

    status_inner, _status_cvs = _make_glass_card(bot_page, height=90)

    status_title = tk.StringVar(value="Not started")
    status_sub = tk.StringVar(value="Click Start Bot to launch the listener")
    tk.Label(status_inner, textvariable=status_title, bg=THEME["card_glass"],
             fg=THEME["text"], font=UI_FONTS.get("h2", ("Arial", 13, "bold")), anchor="w"
             ).pack(fill="x", padx=18, pady=(16, 2))
    tk.Label(status_inner, textvariable=status_sub, bg=THEME["card_glass"],
             fg=THEME["gray_text"], font=UI_FONTS.get("body", ("Arial", 10)), anchor="w"
             ).pack(fill="x", padx=18, pady=(0, 16))

    ts_badge = tk.Label(
        status_inner, text="Updated --:--:--",
        bg=THEME["card_alt"], fg=THEME["gray_text"],
        font=UI_FONTS.get("mono", ("Courier New", 9)),
        padx=10, pady=4,
        highlightbackground=THEME["border"], highlightthickness=1,
    )
    ts_badge.place(relx=1.0, rely=0.0, x=-18, y=16, anchor="ne")

    # --- Action buttons: real glass pill buttons ---
    action_inner, _action_cvs = _make_glass_card(bot_page, height=68)
    btn_row = tk.Frame(action_inner, bg=THEME["card_glass"])
    btn_row.pack(fill="x", padx=18, pady=14)

    def start_bot() -> None:
        start_button.set_enabled(False)
        root.update_idletasks()

        def _work():
            result = do_start()
            def _after():
                if not result.get("ok"):
                    messagebox.showerror(APP_NAME, result.get("message", "Bot could not start."))
                refresh_ui(pages_hint={"bot", "dashboard"})
            root.after(0, _after)

        import threading
        threading.Thread(target=_work, daemon=True).start()

    def stop_bot() -> None:
        stop_button.set_enabled(False)
        root.update_idletasks()

        def _work():
            result = do_stop()
            def _after():
                if not result.get("ok"):
                    messagebox.showerror(APP_NAME, result.get("message", "Bot could not stop."))
                refresh_ui(pages_hint={"bot", "dashboard"})
            root.after(0, _after)

        import threading
        threading.Thread(target=_work, daemon=True).start()

    start_button = GlassButton(btn_row, "Start Bot", start_bot, variant="primary", width=140, height=38, icon="\u25b6")
    start_button.pack(side="left", padx=(0, 10))
    stop_button = GlassButton(btn_row, "Stop Bot", stop_bot, variant="danger", width=130, height=38, icon="\u25aa")
    stop_button.pack(side="left", padx=(0, 10))
    GlassButton(btn_row, "Refresh", lambda: refresh_ui(pages_hint={"bot", "dashboard"}),
                variant="secondary", width=110, height=38, icon="\u21bb").pack(side="left", padx=(0, 10))
    GlassButton(btn_row, "Reports Folder", lambda: open_path(RUNTIME_DIR / "reports"),
                variant="secondary", width=150, height=38).pack(side="left", padx=(0, 10))
    GlassButton(btn_row, "Runtime Folder", lambda: open_path(RUNTIME_DIR),
                variant="secondary", width=150, height=38).pack(side="left")

    # ------------------------------------------------------------
    # Reports Page
    # ------------------------------------------------------------
    reports_page = tk.Frame(main_area, bg=THEME["bg"])
    pages["reports"] = reports_page

    rep_header = tk.Frame(reports_page, bg=THEME["bg"])
    rep_header.pack(fill="x", pady=(0, 18))
    tk.Label(rep_header, text="Generated Reports", bg=THEME["bg"],
             fg=THEME["text"], font=UI_FONTS.get("h1", ("Arial", 20, "bold")), anchor="w"
             ).pack(side="left")

    rep_actions = tk.Frame(reports_page, bg=THEME["bg"])
    rep_actions.pack(fill="x", pady=(0, 14))

    def trigger_generate_report() -> None:
        import threading
        def _worker():
            try:
                from app.services.history_service import save_snapshot
                from app.services.daily_pdf_service import build_and_send_24h_pdf_report
                save_snapshot()
                build_and_send_24h_pdf_report()
                root.after(0, lambda: messagebox.showinfo(APP_NAME, "PDF Report generated and dispatched!"))
                root.after(0, refresh_reports_list)
            except Exception as err:
                root.after(0, lambda: messagebox.showerror(APP_NAME, f"Report generation error: {err}"))
        threading.Thread(target=_worker, daemon=True).start()
        messagebox.showinfo(APP_NAME, "Report generation triggered in background...")

    GlassButton(rep_actions, "Generate 24h PDF Report Now", trigger_generate_report,
                variant="primary", width=260, height=38, icon="\u2b07").pack(side="left", padx=(0, 10))
    GlassButton(rep_actions, "Open Reports Folder", lambda: open_path(RUNTIME_DIR / "reports"),
                variant="secondary", width=190, height=38).pack(side="left")

    rep_card, rep_outer = _make_glass_card(reports_page)
    rep_outer.pack(fill="both", expand=True)

    rep_listbox = tk.Listbox(
        rep_card, bg=THEME["card_glass"], fg=THEME["text"],
        font=UI_FONTS.get("body", ("Arial", 10)),
        selectbackground=THEME["indigo_soft"], selectforeground=THEME["text"],
        highlightthickness=0, borderwidth=0, activestyle="none", cursor="hand2",
    )
    rep_listbox.pack(fill="both", expand=True, padx=16, pady=16)

    def open_selected_report(_event=None) -> None:
        selection = rep_listbox.curselection()
        if not selection:
            return
        filename = rep_listbox.get(selection[0]).split("  (")[0].strip()
        report_path = RUNTIME_DIR / "reports" / filename
        if not report_path.exists():
            report_path = ROOT / "reports" / filename
        if report_path.exists():
            open_path(report_path)
        else:
            messagebox.showerror(APP_NAME, f"File not found: {filename}")

    rep_listbox.bind("<Double-Button-1>", open_selected_report)

    def refresh_reports_list() -> None:
        def _work():
            reports_dir = RUNTIME_DIR / "reports"
            candidates = list(reports_dir.glob("*.pdf")) if reports_dir.exists() else []
            root_reports = ROOT / "reports"
            if root_reports.exists():
                candidates.extend(root_reports.glob("*.pdf"))
            seen, unique_reports = set(), []
            for pdf in candidates:
                if pdf.name not in seen:
                    seen.add(pdf.name)
                    unique_reports.append(pdf)
            unique_reports.sort(key=lambda p: p.stat().st_mtime, reverse=True)
            rows = []
            for pdf in unique_reports:
                mtime = time.strftime("%Y-%m-%d %H:%M", time.localtime(pdf.stat().st_mtime))
                size_kb = round(pdf.stat().st_size / 1024, 1)
                rows.append(f"{pdf.name}  ({mtime} \u00b7 {size_kb} KB)")

            def _apply():
                rep_listbox.delete(0, tk.END)
                if not rows:
                    rep_listbox.insert(tk.END, "No PDF reports found. Click 'Generate 24h PDF Report Now' to create one.")
                else:
                    for row in rows:
                        rep_listbox.insert(tk.END, row)
            root.after(0, _apply)

        import threading
        threading.Thread(target=_work, daemon=True).start()

    # ------------------------------------------------------------
    # Settings Page
    # ------------------------------------------------------------
    settings_page = tk.Frame(main_area, bg=THEME["bg"])
    pages["settings"] = settings_page
    tk.Label(settings_page, text="Settings", bg=THEME["bg"],
             fg=THEME["text"], font=UI_FONTS.get("h1", ("Arial", 20, "bold")), anchor="w"
             ).pack(fill="x", pady=(0, 16))

    drive_inner, drive_card_outer = _make_glass_card(settings_page, height=90)
    drive_card_outer.pack(fill="x", pady=(0, 16))

    drive_row = tk.Frame(drive_inner, bg=THEME["card_glass"])
    drive_row.pack(fill="x", padx=18, pady=16)
    tk.Label(drive_row, text="Google Drive", bg=THEME["card_glass"],
             fg=THEME["text"], font=UI_FONTS.get("h2", ("Arial", 13, "bold")), anchor="w"
             ).pack(side="left")
    drive_status_lbl = tk.Label(drive_row, text="", bg=THEME["card_glass"],
                                fg=THEME["gray_text"],
                                font=UI_FONTS.get("body", ("Arial", 10)))
    drive_status_lbl.pack(side="left", padx=(12, 0))

    def _do_drive_auth():
        import threading
        def _worker():
            result = reauthorize_drive()
            color = THEME["emerald_text"] if result["ok"] else THEME["coral_text"]
            root.after(0, lambda: messagebox.showinfo(APP_NAME, result["message"]) if result["ok"]
                       else messagebox.showerror(APP_NAME, result["message"]))
            root.after(0, lambda: drive_status_lbl.configure(
                text="\u2713 Authorized" if result["ok"] else "\u2717 Failed", fg=color))
            root.after(0, lambda: refresh_ui(pages_hint={"settings"}))
        threading.Thread(target=_worker, daemon=True).start()
        drive_status_lbl.configure(text="Authorizing... (browser will open)", fg=THEME["amber_text"])

    GlassButton(drive_row, "Authorize Google Drive", _do_drive_auth,
                variant="primary", width=220, height=34, icon="\U0001F511").pack(side="right")

    settings_text = tk.Label(
        settings_page, bg=THEME["bg"], fg=THEME["gray_text"],
        font=UI_FONTS.get("body", ("Arial", 10)),
        anchor="w", justify="left", wraplength=700,
    )
    settings_text.pack(fill="x", pady=(0, 16))

    # ------------------------------------------------------------
    # Refresh logic — split into a cheap synchronous part (status,
    # settings text) and a background-threaded part (DB + file I/O),
    # so nothing here can freeze the UI or delay the cursor/click response.
    # ------------------------------------------------------------
    def refresh_ui(pages_hint: set | None = None) -> None:
        visible = pages_hint or {current_page["name"]}

        settings = check_settings()
        status = get_status()
        running = bool(status.get("running"))

        if running:
            badge_text, badge_bg, badge_fg = "\u25cf  Bot running", THEME["emerald_soft"], THEME["emerald_text"]
            status_title.set("Running")
            status_sub.set("Bot is connected and processing updates")
        elif "exited" in status.get("state", ""):
            badge_text, badge_bg, badge_fg = "\u25cf  Bot stopped", THEME["coral_soft"], THEME["coral_text"]
            status_title.set("Stopped")
            status_sub.set(status.get("state", "stopped").capitalize())
        else:
            badge_text, badge_bg, badge_fg = "\u25cf  Not started", THEME["amber_soft"], THEME["amber_text"]
            status_title.set("Not started")
            status_sub.set("Click Start bot to launch listener")

        ts_badge.configure(text="Updated " + time.strftime("%H:%M:%S"))
        status_badge.configure(text=badge_text, bg=badge_bg, fg=badge_fg)
        start_button.set_enabled(not running)
        stop_button.set_enabled(running)

        missing_bits = []
        if settings["missingRequired"]:
            missing_bits.append("Missing required: " + ", ".join(settings["missingRequired"]))
        if settings["missingRecommended"]:
            missing_bits.append("Missing recommended: " + ", ".join(settings["missingRecommended"]))
        if not missing_bits:
            missing_bits.append("All required and recommended settings are configured.")
        settings_text.configure(
            text=(
                f"Runtime folder: {settings['runtimeDir']}\n"
                f"Database ready: {'yes' if settings['databaseReady'] else 'no'}\n"
                f"Telegram session ready: {'yes' if settings['telegramSessionReady'] else 'no'}\n"
                f"Drive credentials ready: {'yes' if settings['driveCredentialsReady'] else 'no'}\n\n"
                + "\n".join(missing_bits)
            )
        )

        # Heavy work (SQLite + file globbing) only runs for the page(s) that
        # actually need it, and always off the main thread.
        if "dashboard" in visible:
            import threading
            def _work():
                data = fetch_dashboard_data()
                def _apply():
                    card_active.set(data["active"])
                    card_completed.set(data["completed"])
                    card_risk.set(data["at_risk"])
                    card_milestone.set(data["next_milestone"])
                    for child in timeline_rows.winfo_children():
                        child.pack_forget()
                    if data["employees"]:
                        for emp in data["employees"]:
                            row = TaskRow(timeline_rows, emp["name"], emp["progress"], emp["tasks"])
                            row.pack(fill="x", pady=6)
                    else:
                        timeline_empty_label.pack(anchor="w", pady=6)
                root.after(0, _apply)
            threading.Thread(target=_work, daemon=True).start()

        if "reports" in visible:
            refresh_reports_list()

    def on_close() -> None:
        cleanup_bot_process()
        root.destroy()

    def tick() -> None:
        refresh_ui(pages_hint={current_page["name"]})
        root.after(5000, tick)

    root.protocol("WM_DELETE_WINDOW", on_close)
    show_page("dashboard")
    root.after(5000, tick)
    root.mainloop()


def run_bot() -> None:
    write_log("INFO Starting Telethon bot listener process...")
    import asyncio
    try:
        from run_listener import run_forever
        asyncio.run(run_forever())
    except Exception as exc:
        write_log(f"ERROR Bot listener exception: {exc}")
        print(f"Bot listener error: {exc}")


if __name__ == "__main__":
    load_settings()
    if "--bot" in sys.argv:
        run_bot()
    else:
        run_dashboard()
