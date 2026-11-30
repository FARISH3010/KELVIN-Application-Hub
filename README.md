# KELVIN Application Hub

**KELVIN Application Hub** is a unified Windows desktop launcher and AI productivity suite built with **CustomTkinter**. It provides a centralized dark-themed interface (`SYSTEM LAUNCHER`) to initialize and manage four specialized AI-powered desktop applications.

---

## Included Applications

| # | Application | Description | Directory |
|---|-------------|-------------|-----------|
| 1 | **AI Attendance Agent** | Automated AI-powered attendance tracking desktop application with a local backend service. | `AI ATTENDANCE AGENT/` |
| 2 | **Nexus Engine** | Document/invoice extraction and Google Drive pipeline automation tool with a React frontend and FastAPI/PyWebView backend. | `nexus-engine/` |
| 3 | **Project Tracker AI** | Windows desktop project tracking and reporting assistant with Telegram and Google Drive integration. | `project_tracker_ai_windows_desktop/` |
| 4 | **SecureRAG** | Local Retrieval-Augmented Generation (RAG) desktop application for secure document querying. | `securerag/` |

---

## Tools & Technologies Used

- **Launcher UI:** Python, [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter), Pillow (PIL)
- **Packaging:** PyInstaller (`launcher.spec`, `NexusEngine.spec`, `project_tracker_ai.spec`)
- **Nexus Engine:** FastAPI, Uvicorn, PyWebView, Pydantic, OpenAI, Google GenAI (`google-genai`), Google Drive API, OpenPyXL, React + Vite + Node.js (`nexus-frontend/`)
- **Project Tracker AI:** Python, Telegram session/listener integration, Google Drive API, PyInstaller

---

## Project Structure

```text
KELVIN_APPLICATION/
├── launcher.py                          # Main CustomTkinter launcher application
├── launcher.spec                        # PyInstaller spec for building launcher.exe
├── logo.ico                             # Application hub icon
├── app1_logo.png                        # AI Attendance Agent icon
├── app2_logo.png                        # Nexus Engine icon
├── app3_logo.png                        # Project Tracker AI icon
├── app4_logo.png                        # SecureRAG icon
├── AI ATTENDANCE AGENT/                 # App 1: AI Attendance Agent
├── nexus-engine/                        # App 2: Nexus Engine (FastAPI + React)
├── project_tracker_ai_windows_desktop/  # App 3: Project Tracker AI
└── securerag/                           # App 4: SecureRAG
```

---

## Prerequisites

- **OS:** Windows 10 / 11
- **Python:** 3.10+ (ensure **"Add Python to PATH"** is checked during installation)
- **Node.js:** LTS version (required if building `nexus-engine/nexus-frontend`)

---

## How to Run

### 1. Clone the Repository
```bash
git clone https://github.com/FARISH3010/KELVIN-Application-Hub.git
cd KELVIN-Application-Hub
```

### 2. Set Up & Run the Launcher
```bash
python -m venv venv
venv\Scripts\activate
pip install customtkinter pillow pyinstaller
python launcher.py
```

### 3. Build `launcher.exe` (Optional)
```bash
pyinstaller launcher.spec
```
The compiled executable will be generated in `dist/launcher.exe`.

### 4. Sub-Application Setup
- **Nexus Engine:** See [`nexus-engine/README.md`](nexus-engine/README.md) for installing Python dependencies, building the React frontend (`npm install && npm run build`), adding `.env` / `credentials.json` / `token.json`, and packaging `NexusEngine.exe`.
- **Project Tracker AI:** See [`project_tracker_ai_windows_desktop/RUN_ON_WINDOWS.md`](project_tracker_ai_windows_desktop/RUN_ON_WINDOWS.md) for environment setup, credentials, and running `build_windows.bat`.
- **AI Attendance Agent & SecureRAG:** Ensure their respective `app.exe` executables are placed in `AI ATTENDANCE AGENT/app.exe` and `securerag/app.exe` so the launcher can start them.

---

## Note on Ignored Files

Large compiled binaries (`*.exe`, `dist/`, `build/`), virtual environments (`venv/`, `testvenv/`), `node_modules/`, and sensitive credential files (`.env`, `credentials.json`, `token.json`, `client_secrets.json`, `*.session`) are excluded via `.gitignore`.
