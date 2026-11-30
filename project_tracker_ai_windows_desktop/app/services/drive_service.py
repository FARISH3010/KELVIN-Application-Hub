import json
import mimetypes
import os
from pathlib import Path

import requests

from app.runtime_paths import drive_credentials_path


CREDS_FILE = drive_credentials_path()
TARGET_DRIVE_FOLDER_ID = "1zwpirrWs2X0du19QschRkIPDNaHnTtJu"
EXPECTED_DRIVE_ACCOUNT = "mdamar361@gmail.com"
TOKEN_URL = "https://oauth2.googleapis.com/token"
DRIVE_FILES_URL = "https://www.googleapis.com/drive/v3/files"
DRIVE_UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart"
DRIVE_ABOUT_URL = "https://www.googleapis.com/drive/v3/about"


def safe_drive_name(value: str, default: str = "Unknown_Employee") -> str:
    text = str(value or default).strip()
    text = "".join(c if c.isalnum() or c in (" ", "_", "-", ".") else "_" for c in text)
    text = "_".join(text.split())
    return text.strip("._-") or default


class DriveManager:
    """Uploads reports to Google Drive using stored OAuth credentials."""

    def __init__(self):
        self.creds = self._load_credentials()
        self.access_token = self._get_access_token()
        self.account_email = self._get_account_email()
        if self.account_email != "unknown" and self.account_email.lower() != EXPECTED_DRIVE_ACCOUNT:
            print(
                f"[WARN] Google Drive token is for [{self.account_email}], "
                f"but the shared folder permission is expected for [{EXPECTED_DRIVE_ACCOUNT}]."
            )
        else:
            print(f"[DRIVE] Authenticated Google Drive account: {self.account_email}")

    def _load_credentials(self) -> dict:
        path = Path(CREDS_FILE)
        print(f"[DRIVE] Loading credentials from: {path}")
        if not path.exists():
            raise RuntimeError(
                "Google Drive credentials not found. Put mycreds.txt beside the app or in the runtime folder."
            )
        with path.open("r", encoding="utf-8") as fh:
            creds = json.load(fh)
        required = ["client_id", "client_secret", "refresh_token"]
        missing = [key for key in required if not creds.get(key)]
        if missing:
            raise RuntimeError("Google Drive credentials are missing: " + ", ".join(missing))
        return creds

    def _save_credentials(self) -> None:
        with Path(CREDS_FILE).open("w", encoding="utf-8") as fh:
            json.dump(self.creds, fh)

    def _get_access_token(self) -> str:
        response = requests.post(
            TOKEN_URL,
            data={
                "client_id": self.creds["client_id"],
                "client_secret": self.creds["client_secret"],
                "refresh_token": self.creds["refresh_token"],
                "grant_type": "refresh_token",
            },
            timeout=30,
        )
        if response.status_code != 200:
            raise RuntimeError(f"Could not refresh Google Drive token: {response.text[:500]}")
        payload = response.json()
        access_token = payload.get("access_token")
        if not access_token:
            raise RuntimeError("Google Drive token response did not include access_token.")
        self.creds["access_token"] = access_token
        self._save_credentials()
        return access_token

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.access_token}"}

    def _get_account_email(self) -> str:
        response = requests.get(
            DRIVE_ABOUT_URL,
            headers=self._headers(),
            params={"fields": "user(emailAddress)"},
            timeout=30,
        )
        if response.status_code != 200:
            print(f"[WARN] Could not verify Google Drive account email: {response.text[:300]}")
            return "unknown"
        return response.json().get("user", {}).get("emailAddress") or "unknown"

    def get_or_create_folder(self, folder_name: str, parent_id: str = None) -> str:
        parent = parent_id or "root"
        query = (
            "name = '" + folder_name.replace("'", "\\'") + "' "
            "and mimeType = 'application/vnd.google-apps.folder' "
            "and trashed = false "
            f"and '{parent}' in parents"
        )
        response = requests.get(
            DRIVE_FILES_URL,
            headers=self._headers(),
            params={
                "q": query,
                "fields": "files(id,name)",
                "pageSize": 10,
                "supportsAllDrives": "true",
                "includeItemsFromAllDrives": "true",
            },
            timeout=30,
        )
        if response.status_code != 200:
            raise RuntimeError(
                f"Could not search Drive folder using Google account [{self.account_email}]. "
                f"Shared folder: {TARGET_DRIVE_FOLDER_ID}. Error: {response.text[:500]}"
            )
        files = response.json().get("files", [])
        if files:
            return files[0]["id"]

        metadata = {
            "name": folder_name,
            "mimeType": "application/vnd.google-apps.folder",
            "parents": [parent],
        }
        create_response = requests.post(
            DRIVE_FILES_URL,
            headers={**self._headers(), "Content-Type": "application/json"},
            data=json.dumps(metadata),
            params={"fields": "id,name", "supportsAllDrives": "true"},
            timeout=30,
        )
        if create_response.status_code not in (200, 201):
            raise RuntimeError(
                f"Could not create Drive folder [{folder_name}] using Google account [{self.account_email}]. "
                f"Shared folder: {TARGET_DRIVE_FOLDER_ID}. Error: {create_response.text[:500]}"
            )
        return create_response.json()["id"]

    def upload_file(self, file_path: str, company_name: str = "kelvin6k", person_name: str = "Ammar") -> str:
        if not os.path.exists(file_path):
            raise FileNotFoundError(file_path)

        clean_person = safe_drive_name(person_name)
        employee_folder_id = self.get_or_create_folder(clean_person, parent_id=TARGET_DRIVE_FOLDER_ID)
        original_file_name = os.path.basename(file_path)
        file_name = f"{clean_person}_{original_file_name}" if not original_file_name.startswith(clean_person) else original_file_name
        mime_type = mimetypes.guess_type(file_path)[0] or "application/pdf"
        metadata = {"name": file_name, "parents": [employee_folder_id]}

        with open(file_path, "rb") as fh:
            files = {
                "metadata": ("metadata", json.dumps(metadata), "application/json; charset=UTF-8"),
                "file": (file_name, fh, mime_type),
            }
            response = requests.post(
                DRIVE_UPLOAD_URL,
                headers=self._headers(),
                files=files,
                params={"fields": "id,name,webViewLink", "supportsAllDrives": "true"},
                timeout=120,
            )
        if response.status_code not in (200, 201):
            raise RuntimeError(
                f"Could not upload PDF to Drive using Google account [{self.account_email}]. "
                f"Shared folder: {TARGET_DRIVE_FOLDER_ID}/{clean_person}. Error: {response.text[:500]}"
            )
        uploaded = response.json()
        print(f"[OK] Uploaded '{file_name}' to Drive folder {TARGET_DRIVE_FOLDER_ID}/{clean_person}/ as {self.account_email}")
        return uploaded.get("id", "")

    def upload_employee_report(self, file_path: str, employee_name: str = "Ammar", company_name: str = "kelvin6k") -> str:
        return self.upload_file(file_path=file_path, company_name=company_name, person_name=employee_name)


def get_drive_instance():
    return DriveManager()


def get_or_create_folder(drive, folder_name: str, parent_id: str = None) -> str:
    return drive.get_or_create_folder(folder_name=folder_name, parent_id=parent_id)


def upload_pdf_report_to_drive(company_name: str, employee_name: str, pdf_file_path: str):
    return DriveManager().upload_file(
        file_path=pdf_file_path,
        company_name=company_name,
        person_name=employee_name,
    )
