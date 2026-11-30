# Build with: pyinstaller --clean --noconfirm project_tracker_ai.spec
#
# Keep hidden imports conservative. Collecting every submodule from packages
# such as pydrive2/oauth2client can import interactive helper scripts during
# analysis, which is what causes prompts like "enter prime p:" on Windows.
#
# NOTE: oauth2client.tools is intentionally excluded from hiddenimports.
# It imports argparse and calls into rsa.prime which triggers the interactive
# "enter prime p:" prompt during PyInstaller analysis. This app uses a
# pre-authorised mycreds.txt token, so the interactive auth-flow tools
# module is not needed at runtime in the frozen binary.
hiddenimports = [
    "telethon",
    "telethon.sessions",
    "telethon.crypto",
    "apscheduler.schedulers.asyncio",
    "sqlalchemy",
    "google.genai",
    "pydrive2",
    "pydrive2.auth",
    "pydrive2.drive",
    "pydrive2.files",
    "pydrive2.fs",
    "oauth2client",
    "oauth2client.client",
    "oauth2client.file",
    # oauth2client.tools intentionally omitted – triggers interactive prompt
    "googleapiclient",
    "googleapiclient.discovery",
    "googleapiclient.http",
    "yaml",
    "psutil",
    "tkinter",
    "tkinter.ttk",
    "tkinter.scrolledtext",
]

excludes = [
    # rsa CLI / demo helpers contain interactive prompts ("enter prime p:")
    # that fire during PyInstaller analysis if collected.
    "rsa.cli",
    "rsa.util",
    "rsa.parallel",
    # oauth2client.tools triggers the same issue via argparse + rsa helpers
    "oauth2client.tools",
]


a = Analysis(
    ["desktop/windows_desktop.py"],
    pathex=[],
    binaries=[],
    datas=[
	("assets", "assets"),
        ("app", "app"),
        ("run_listener.py", "."),
        ("test_backend.py", "."),
        ("requirements.txt", "."),
        (".env", "."),
        ("project_tracker_session.session", "."),
        ("client_secrets.json", "."),
        ("mycreds.txt", "."),
        ("data/project.db", "data"),
        ("app/data/project.db", "app/data"),
    ],
    hiddenimports=hiddenimports,
    hookspath=["pyinstaller_hooks"],
    hooksconfig={},
    runtime_hooks=["pyinstaller_hooks/rthook-rsa-cli.py"],
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Project Tracker AI",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
