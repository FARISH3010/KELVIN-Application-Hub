from desktop.windows_desktop import check_settings, install_safe_print, load_settings
from unittest.mock import MagicMock, patch


def main():
    load_settings()
    install_safe_print()

    print("[TEST] Checking dashboard settings")
    print(check_settings())

    from app.services.database_service import (
        fetch_all_user_activity_24h,
        get_last_reporter,
        init_db,
        save_message,
        save_task,
    )

    print("[TEST] Checking database")
    init_db()
    original_update = "Completed backend smoke test and fixed Google Drive upload pipeline."
    save_message(999001, "Backend Test User", "Backend Test Chat", original_update)
    save_task(
        "Backend Test User",
        "Backend smoke test",
        "Completed",
        "Backend Test Chat",
        100,
        raw_text=original_update,
        raw_message=original_update,
    )
    print("[TEST] Activity rows:", len(fetch_all_user_activity_24h()))
    print("[TEST] Last reporter:", get_last_reporter())

    from app.services.history_service import save_snapshot
    from app.services.compare_service import get_daily_comparison

    print("[TEST] Checking snapshot/comparison")
    save_snapshot()
    comparison = get_daily_comparison()
    print("[TEST] Comparison rows:", len(comparison))
    if not any(row.get("raw_message") == original_update for row in comparison):
        raise RuntimeError("Original Telegram message was not preserved in comparison data.")

    from app.services.daily_pdf_service import generate_pdf_report, safe_filename

    print("[TEST] Checking PDF generation")
    print("[TEST] Safe filename:", safe_filename("Backend Test User"))
    generate_pdf_report(
        "backend_smoke_report.pdf",
        "Backend Test User",
        [{"label": "Completed", "title": "Backend smoke test", "raw_message": original_update, "raw_text": original_update, "yesterday_progress": 0, "today_progress": 100}],
    )

    from app.runtime_paths import drive_credentials_path
    from app.services.drive_service import DriveManager, EXPECTED_DRIVE_ACCOUNT, TARGET_DRIVE_FOLDER_ID, safe_drive_name

    print("[TEST] Drive folder:", TARGET_DRIVE_FOLDER_ID)
    print("[TEST] Drive credentials path:", drive_credentials_path())
    print("[TEST] Checking mocked Drive upload")

    mock_token = MagicMock(status_code=200)
    mock_token.json.return_value = {"access_token": "test-token"}
    mock_about = MagicMock(status_code=200)
    mock_about.json.return_value = {"user": {"emailAddress": EXPECTED_DRIVE_ACCOUNT}}
    mock_folder_search = MagicMock(status_code=200)
    mock_folder_search.json.return_value = {"files": []}
    mock_folder_create = MagicMock(status_code=200)
    mock_folder_create.json.return_value = {"id": "employee-folder-id", "name": "Backend_Test_User"}
    mock_upload = MagicMock(status_code=200)
    mock_upload.json.return_value = {"id": "file123", "name": "Backend_Test_User_report.pdf"}

    with patch("app.services.drive_service.requests.post", side_effect=[mock_token, mock_folder_create, mock_upload]), \
            patch("app.services.drive_service.requests.get", side_effect=[mock_about, mock_folder_search]):
        drive_mgr = DriveManager()
        file_id = drive_mgr.upload_employee_report("backend_smoke_report.pdf", "Backend Test User")
    if file_id != "file123":
        raise RuntimeError("Mocked Drive upload did not return the expected file id.")
    if safe_drive_name("FARISH\u2728\u2728\u2728") != "FARISH":
        raise RuntimeError("Drive folder name sanitization failed.")

    import run_listener

    print("[TEST] Listener import:", bool(run_listener))
    print("[OK] Backend smoke test completed")


if __name__ == "__main__":
    main()
