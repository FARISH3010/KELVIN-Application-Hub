# Project Tracker AI Windows Desktop App

This is a standalone Windows desktop app. It does not use Docker, docker-compose, Oracle Cloud, or any server deployment.

## Build On Windows

1. Install Python 3.13 from `https://www.python.org/downloads/windows/`.
2. During Python install, tick `Add python.exe to PATH`.
3. Right-click `project_tracker_ai_windows_desktop.zip` and click `Extract All`.
4. Open the extracted `project_tracker_ai_windows` folder.
5. Double-click `build_windows.bat`.
6. When the build finishes, open:

If you accidentally double-click `build_windows.bat` from inside the zip preview, the script will search Downloads, Desktop, and Documents for `project_tracker_ai_windows_desktop*.zip`, extract the project to your Desktop, and start the build from the extracted copy automatically.

```text
dist\Project Tracker AI.exe
```

The build script creates a fresh `.venv`, installs all packages, clears old `build` and `dist` folders, and produces the `.exe`.
It also disables user-site packages so unrelated Python packages on the PC cannot leak into the build.

Optional backend check:

```text
test_backend.bat
```

This checks database setup, task saving, snapshot/comparison, PDF generation, and listener imports without connecting to Telegram.

## Full App Workflow

1. Open `Project Tracker AI.exe`.
2. The Project Tracker AI desktop window opens directly.
3. Check the `Readiness` panel.
4. If required settings are missing, edit `.env`, close the app, and reopen it.
5. Click `Start bot`.
6. The bot starts the Telegram listener.
7. It listens to `KELVIN6K WORK FLOW & UPDATES`.
8. New Telegram updates are analyzed by AI.
9. Tasks are saved into local SQLite.
10. Daily reports are generated into the runtime reports folder.
11. Reports are sent by email when Gmail settings are present.
12. Google Drive upload uses the bundled Drive credentials and uploads reports when the credentials are valid.
13. Click `Stop bot` to stop the listener.
14. Use `Activity Log` inside the desktop app to see live errors and bot activity.

## Required `.env` Settings

Keep these values in `.env` before building or beside the `.exe` before running:

```env
API_ID=
API_HASH=
PHONE=
GEMINI_API_KEY=
GMAIL_USER=
GMAIL_APP_PASSWORD=
REPORT_RECIPIENT_EMAIL=
```

`API_ID`, `API_HASH`, and `PHONE` are required to start the Telegram listener.
`GEMINI_API_KEY`, Gmail settings, and `REPORT_RECIPIENT_EMAIL` are required for the full AI/report/email flow.

## Runtime Data

Logs and generated runtime folders are written to:

```text
%LOCALAPPDATA%\ProjectTrackerAI
```

The app copies your bundled SQLite database, Telegram session, and Google Drive token into that runtime folder on first use.

Important runtime files:

```text
%LOCALAPPDATA%\ProjectTrackerAI\data\project.db
%LOCALAPPDATA%\ProjectTrackerAI\project_tracker_session.session
%LOCALAPPDATA%\ProjectTrackerAI\reports
%LOCALAPPDATA%\ProjectTrackerAI\logs\bot.log
```

## If Build Gets Stuck Or Fails

Close the build window, delete `.venv`, `build`, and `dist`, then run `build_windows.bat` again. The updated script normally does this cleanup automatically.

If Windows says Python 3.13 is missing, install Python 3.13 and tick `Add python.exe to PATH`, then run `build_windows.bat` again.

If you previously extracted an older zip, delete that whole old `project_tracker_ai_windows` folder before extracting the new one. Reusing an old folder can keep old build files and cause the RSA prompt again.
